"""
Subpacote de Entrada/Saída e Gerenciamento Centralizado de Artefatos.
"""

from src.io.artifact_store import (
    ArtifactStore,
    get_artifact_path,
    get_stage_output_dir,
    load_artifact_gdf,
    save_artifact_gdf,
)

__all__ = [
    "ArtifactStore",
    "get_artifact_path",
    "get_stage_output_dir",
    "load_artifact_gdf",
    "save_artifact_gdf",
]
