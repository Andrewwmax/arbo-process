"""
Módulo de Gerenciamento Centralizado de Artefatos Espaciais e Tabulares.

Fornece a classe ArtifactStore e funções utilitárias para resolução
padronizada de caminhos, leitura e escrita de saídas das Etapas 1 a 6
utilizando as constantes de subdiretório OUTPUT_SUBDIR_*.
"""

from pathlib import Path
import geopandas as gpd

from src.config import (
    DEFAULT_CRS,
    OUTPUT_SUBDIR_COMPARATIVOS,
    OUTPUT_SUBDIR_ESPECIES,
    OUTPUT_SUBDIR_IMAGENS,
    OUTPUT_SUBDIR_INDICES,
    OUTPUT_SUBDIR_MATRIZ,
    OUTPUT_SUBDIR_METRICA,
    OUTPUT_SUBDIR_VAGOS,
    get_output_dir,
)
from src.logs.the_logger import get_app_logger
from src.validation.schema_validator import ensure_metric_crs

logger = get_app_logger()

STAGE_SUBDIRS: dict[str, str] = {
    "indices": OUTPUT_SUBDIR_INDICES,
    "1": OUTPUT_SUBDIR_INDICES,
    "vagos": OUTPUT_SUBDIR_VAGOS,
    "2": OUTPUT_SUBDIR_VAGOS,
    "metrica": OUTPUT_SUBDIR_METRICA,
    "3": OUTPUT_SUBDIR_METRICA,
    "matriz": OUTPUT_SUBDIR_MATRIZ,
    "4": OUTPUT_SUBDIR_MATRIZ,
    "especies": OUTPUT_SUBDIR_ESPECIES,
    "5": OUTPUT_SUBDIR_ESPECIES,
    "imagens": OUTPUT_SUBDIR_IMAGENS,
    "comparativos": OUTPUT_SUBDIR_COMPARATIVOS,
    "6": OUTPUT_SUBDIR_COMPARATIVOS,
}

STAGE_FILE_PREFIXES: dict[str, str] = {
    "vagos": "pixels_vagos",
    "2": "pixels_vagos",
    "metrica": "metrica_espacial",
    "3": "metrica_espacial",
    "matriz": "matriz_decisao",
    "4": "matriz_decisao",
    "especies": "especies_selecionadas",
    "5": "especies_selecionadas",
}

STAGE_DEFAULT_LAYERS: dict[str, str] = {
    "vagos": "centroides_vagos",
    "2": "centroides_vagos",
    "metrica": "metrica_espacial",
    "3": "metrica_espacial",
    "matriz": "centroides_avaliados",
    "4": "centroides_avaliados",
    "especies": "covas_especies_recomendadas",
    "5": "covas_especies_recomendadas",
}


def get_stage_output_dir(
    stage: str | int,
    base_dir: Path | str | None = None,
) -> Path:
    """
    Retorna o diretório de saída correspondente à etapa especificada.

    Args:
        stage: Identificador da etapa (ex: 'vagos', 2, 'metrica', 3).
        base_dir: Diretório raiz da execução atual. Se omitido, utiliza
                  o contexto gerenciado por get_output_dir.

    Returns:
        Path do subdiretório correspondente criado e pronto para uso.
    """
    stage_key = str(stage).lower()
    subdir_name = STAGE_SUBDIRS.get(stage_key, stage_key)

    if base_dir is not None:
        p = Path(base_dir)
        if p.name == subdir_name:
            target_dir = p
        else:
            target_dir = p / subdir_name
        target_dir.mkdir(parents=True, exist_ok=True)
        return target_dir

    return get_output_dir(subdir_name)


def get_artifact_path(
    stage: str | int,
    municipio_slug: str,
    spectral_index: str = "NDVI",
    ext: str = ".gpkg",
    base_dir: Path | str | None = None,
) -> Path:
    """
    Constrói o caminho canônico do artefato para a etapa e município informados.

    Args:
        stage: Identificador da etapa (ex: 'vagos', 'metrica', 'matriz', 'especies').
        municipio_slug: Slug do município/bairro (ex: 'saomateus', 'colatina').
        spectral_index: Nome do índice espectral (ex: 'NDVI', 'SAVI').
        ext: Extensão do arquivo (padrão: '.gpkg').
        base_dir: Diretório raiz opcional para isolamento de execução.

    Returns:
        Path canônico do arquivo de artefato.
    """
    target_dir = get_stage_output_dir(stage, base_dir)
    stage_key = str(stage).lower()
    prefix = STAGE_FILE_PREFIXES.get(stage_key, stage_key)
    idx_suffix = f"_{spectral_index.lower()}" if spectral_index else ""
    extension = ext if ext.startswith(".") else f".{ext}"
    filename = f"{prefix}_{municipio_slug}{idx_suffix}{extension}"
    return target_dir / filename


def save_artifact_gdf(
    gdf: gpd.GeoDataFrame,
    stage: str | int,
    municipio_slug: str,
    layer_name: str | None = None,
    spectral_index: str = "NDVI",
    base_dir: Path | str | None = None,
) -> Path:
    """
    Salva GeoDataFrame no formato GeoPackage (.gpkg) no caminho canônico do estágio.

    Args:
        gdf: GeoDataFrame a ser persistido.
        stage: Identificador da etapa.
        municipio_slug: Slug do município/bairro.
        layer_name: Nome da camada interna do GPKG (se None, usa o padrão do estágio).
        spectral_index: Nome do índice espectral.
        base_dir: Diretório raiz opcional.

    Returns:
        Path absoluto do artefato salvo.
    """
    stage_key = str(stage).lower()
    output_path = get_artifact_path(
        stage=stage,
        municipio_slug=municipio_slug,
        spectral_index=spectral_index,
        ext=".gpkg",
        base_dir=base_dir,
    )
    layer = layer_name or STAGE_DEFAULT_LAYERS.get(stage_key, "dados")
    gdf.to_file(output_path, driver="GPKG", layer=layer)
    logger.info(f"Artefato físico salvo [{stage_key}]: {output_path}")
    return output_path


def load_artifact_gdf(
    stage: str | int,
    municipio_slug: str,
    layer_name: str | None = None,
    spectral_index: str = "NDVI",
    base_dir: Path | str | None = None,
    expected_crs: str = DEFAULT_CRS,
) -> gpd.GeoDataFrame:
    """
    Carrega GeoDataFrame persistido de uma etapa anterior.

    Args:
        stage: Identificador da etapa.
        municipio_slug: Slug do município/bairro.
        layer_name: Nome da camada interna do GPKG (se None, usa a padrão).
        spectral_index: Nome do índice espectral.
        base_dir: Diretório raiz opcional.
        expected_crs: CRS métrico esperado para validação/reprojeção.

    Returns:
        GeoDataFrame carregado com CRS validado.

    Raises:
        FileNotFoundError: Se o artefato não for encontrado.
    """
    stage_key = str(stage).lower()
    artifact_file = get_artifact_path(
        stage=stage,
        municipio_slug=municipio_slug,
        spectral_index=spectral_index,
        ext=".gpkg",
        base_dir=base_dir,
    )
    if not artifact_file.exists():
        raise FileNotFoundError(
            f"Artefato da etapa '{stage}' não encontrado: {artifact_file}"
        )

    layer = layer_name or STAGE_DEFAULT_LAYERS.get(stage_key, None)
    if layer:
        gdf = gpd.read_file(artifact_file, layer=layer)
    else:
        gdf = gpd.read_file(artifact_file)

    return ensure_metric_crs(gdf, expected_crs)


class ArtifactStore:
    """
    Fachada orientada a objetos para gerenciamento de artefatos de um run específico.
    """

    def __init__(self, base_dir: Path | str | None = None) -> None:
        self.base_dir = Path(base_dir) if base_dir is not None else None

    def get_stage_dir(self, stage: str | int) -> Path:
        """Retorna o diretório de saída correspondente a um estágio."""
        return get_stage_output_dir(stage, self.base_dir)

    def get_path(
        self,
        stage: str | int,
        municipio_slug: str,
        spectral_index: str = "NDVI",
        ext: str = ".gpkg",
    ) -> Path:
        """Retorna o caminho canônico de um artefato."""
        return get_artifact_path(
            stage=stage,
            municipio_slug=municipio_slug,
            spectral_index=spectral_index,
            ext=ext,
            base_dir=self.base_dir,
        )

    def save_gdf(
        self,
        gdf: gpd.GeoDataFrame,
        stage: str | int,
        municipio_slug: str,
        layer_name: str | None = None,
        spectral_index: str = "NDVI",
    ) -> Path:
        """Salva GeoDataFrame no formato GPKG no caminho canônico do estágio."""
        return save_artifact_gdf(
            gdf=gdf,
            stage=stage,
            municipio_slug=municipio_slug,
            layer_name=layer_name,
            spectral_index=spectral_index,
            base_dir=self.base_dir,
        )

    def load_gdf(
        self,
        stage: str | int,
        municipio_slug: str,
        layer_name: str | None = None,
        spectral_index: str = "NDVI",
        expected_crs: str = DEFAULT_CRS,
    ) -> gpd.GeoDataFrame:
        """Carrega GeoDataFrame persistido em GPKG no estágio indicado."""
        return load_artifact_gdf(
            stage=stage,
            municipio_slug=municipio_slug,
            layer_name=layer_name,
            spectral_index=spectral_index,
            base_dir=self.base_dir,
            expected_crs=expected_crs,
        )
