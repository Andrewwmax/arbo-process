"""
Módulo de Contexto de Execução do Pipeline (RunContext).

Fornece a estrutura de dados RunContext para encapsular os diretórios,
parâmetros e estado imutável de uma execução do arbo-process.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import geopandas as gpd

from src.config import ARBO_LOG_FILE, DEFAULT_CRS
from src.io.artifact_store import ArtifactStore


@dataclass(frozen=True)
class RunContext:
    """
    Contexto imutável de uma execução do pipeline arbo-process.

    Encapsula o diretório isolado da execução (datetime + location),
    os parâmetros identificadores principais, a fachada ArtifactStore e
    as referências a arquivos de log e caminhos resolvidos.
    """

    run_output_dir: Path
    municipio_slug: str
    spectral_index: str = "NDVI"
    timestamp: str = ""
    paths: dict[str, Any] = field(default_factory=dict)
    log_file: Path | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "run_output_dir", Path(self.run_output_dir))
        resolved_log = self.log_file if self.log_file is not None else ARBO_LOG_FILE
        object.__setattr__(self, "log_file", Path(resolved_log))

    @property
    def store(self) -> ArtifactStore:
        """Retorna uma instância de ArtifactStore atrelada ao diretório da execução."""
        return ArtifactStore(base_dir=self.run_output_dir)

    def get_stage_dir(self, stage: str | int) -> Path:
        """Atalho para obter o subdiretório de uma etapa específica."""
        return self.store.get_stage_dir(stage)

    def get_artifact_path(
        self,
        stage: str | int,
        spectral_index: str | None = None,
        ext: str = ".gpkg",
    ) -> Path:
        """Atalho para obter o caminho canônico de um artefato da execução."""
        idx = spectral_index or self.spectral_index
        return self.store.get_path(
            stage=stage,
            municipio_slug=self.municipio_slug,
            spectral_index=idx,
            ext=ext,
        )

    def save_gdf(
        self,
        gdf: gpd.GeoDataFrame,
        stage: str | int,
        layer_name: str | None = None,
        spectral_index: str | None = None,
    ) -> Path:
        """Salva GeoDataFrame no ArtifactStore da execução."""
        idx = spectral_index or self.spectral_index
        return self.store.save_gdf(
            gdf=gdf,
            stage=stage,
            municipio_slug=self.municipio_slug,
            layer_name=layer_name,
            spectral_index=idx,
        )

    def load_gdf(
        self,
        stage: str | int,
        layer_name: str | None = None,
        spectral_index: str | None = None,
        expected_crs: str = DEFAULT_CRS,
    ) -> gpd.GeoDataFrame:
        """Carrega GeoDataFrame do ArtifactStore da execução."""
        idx = spectral_index or self.spectral_index
        return self.store.load_gdf(
            stage=stage,
            municipio_slug=self.municipio_slug,
            layer_name=layer_name,
            spectral_index=idx,
            expected_crs=expected_crs,
        )
