"""
Módulo de Carregamento Unificado e Gerenciamento de Camadas de Infraestrutura.

Fornece a classe InfraLayers e a função load_infrastructure para leitura
única das camadas vetoriais de infraestrutura urbana (M4, M5).
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

try:
    from fiona.errors import DataSourceError
except ImportError:
    class DataSourceError(Exception):  # type: ignore[no-redef]
        pass

from src.config import (
    BUFFER_BUEIRO_M,
    BUFFER_FIACAO_M,
    BUFFER_GAS_M,
    BUFFER_POSTE_M,
    BUFFER_TUBULACAO_M,
    DEFAULT_CRS,
)
from src.decision_matrix.buffers_exclusion import generate_exclusion_buffers
from src.logs.the_logger import get_app_logger
from src.validation.schema_validator import ensure_metric_crs, sanitize_geometries

logger = get_app_logger()


def _read_vector_safely_projected(
    path: str | Path,
    expected_crs: str = DEFAULT_CRS,
) -> gpd.GeoDataFrame:
    """Carrega camada vetorial, sanitiza geometrias e assegura CRS métrico projetado."""
    gdf = gpd.read_file(path)
    return ensure_metric_crs(sanitize_geometries(gdf), expected_crs=expected_crs)


def load_layer_safely(
    path: str | Path | None,
    layer_name: str,
    expected_crs: str = DEFAULT_CRS,
    required: bool = False,
) -> gpd.GeoDataFrame | None:
    """
    Carrega camada vetorial com captura de exceções específicas, validação de CRS e log detalhado (A1).
    """
    if not path or not Path(path).exists():
        if required:
            raise FileNotFoundError(
                f"Camada obrigatória '{layer_name}' não encontrada: {path}"
            )
        return None

    try:
        gdf = _read_vector_safely_projected(path, expected_crs=expected_crs)
        logger.info(
            f"Camada '{layer_name}' carregada com sucesso ({len(gdf)} feições): {Path(path).name}"
        )
        return gdf
    except (DataSourceError, FileNotFoundError, ValueError, OSError) as e:
        msg = f"Falha ao carregar camada '{layer_name}' ({path}): {type(e).__name__} - {e}"
        if required:
            logger.error(msg)
            raise
        logger.warning(msg)
        return None
    except Exception as e:
        msg = f"Erro inesperado ao carregar camada '{layer_name}' ({path}): {type(e).__name__} - {e}"
        if required:
            logger.error(msg)
            raise
        logger.warning(msg)
        return None


@dataclass
class InfraLayers:
    """
    Contêiner estruturado para as camadas vetoriais de infraestrutura urbana carregadas.

    Garante leitura única e fornece propriedades consolidadas para fiação,
    tubulações, bueiros e geração de buffers de exclusão.
    """

    postes: gpd.GeoDataFrame | None = None
    tensao_bt: gpd.GeoDataFrame | None = None
    tensao_mt: gpd.GeoDataFrame | None = None
    esgoto: gpd.GeoDataFrame | None = None
    agua: gpd.GeoDataFrame | None = None
    gas: gpd.GeoDataFrame | None = None
    bueiro: gpd.GeoDataFrame | None = None

    _fiacao_cache: gpd.GeoDataFrame | None = field(
        default=None, init=False, repr=False
    )
    _tubulacao_cache: gpd.GeoDataFrame | None = field(
        default=None, init=False, repr=False
    )
    _all_pipes_cache: gpd.GeoDataFrame | None = field(
        default=None, init=False, repr=False
    )

    @property
    def fiacao(self) -> gpd.GeoDataFrame | None:
        """Consolidação sob demanda de redes aéreas de baixa e média tensão."""
        if self._fiacao_cache is None:
            t_gdfs = [
                g
                for g in [self.tensao_bt, self.tensao_mt]
                if g is not None and not g.empty
            ]
            self._fiacao_cache = (
                pd.concat(t_gdfs, ignore_index=True) if t_gdfs else None
            )
        return self._fiacao_cache

    @property
    def tubulacao(self) -> gpd.GeoDataFrame | None:
        """Consolidação sob demanda de redes de água e esgoto (para buffer de tubulação)."""
        if self._tubulacao_cache is None:
            pipe_gdfs = [
                g
                for g in [self.esgoto, self.agua]
                if g is not None and not g.empty
            ]
            self._tubulacao_cache = (
                pd.concat(pipe_gdfs, ignore_index=True) if pipe_gdfs else None
            )
        return self._tubulacao_cache

    @property
    def all_pipes(self) -> gpd.GeoDataFrame | None:
        """Consolidação sob demanda de água, esgoto e gás (para restrição radicular C3)."""
        if self._all_pipes_cache is None:
            pipes = [
                g
                for g in [self.agua, self.esgoto, self.gas]
                if g is not None and not g.empty
            ]
            self._all_pipes_cache = (
                pd.concat(pipes, ignore_index=True) if pipes else None
            )
        return self._all_pipes_cache

    def get_summary_counts(self) -> dict[str, int]:
        """Retorna o inventário numérico de feições de cada camada carregada."""
        return {
            "postes": len(self.postes) if self.postes is not None else 0,
            "tensao_bt": len(self.tensao_bt) if self.tensao_bt is not None else 0,
            "tensao_mt": len(self.tensao_mt) if self.tensao_mt is not None else 0,
            "fiacao_total": len(self.fiacao) if self.fiacao is not None else 0,
            "bueiro": len(self.bueiro) if self.bueiro is not None else 0,
            "agua": len(self.agua) if self.agua is not None else 0,
            "esgoto": len(self.esgoto) if self.esgoto is not None else 0,
            "gas": len(self.gas) if self.gas is not None else 0,
        }

    def build_exclusion_buffers(
        self,
        buffer_poste: float = BUFFER_POSTE_M,
        buffer_fiacao: float = BUFFER_FIACAO_M,
        buffer_tubulacao: float = BUFFER_TUBULACAO_M,
        buffer_gas: float = BUFFER_GAS_M,
        buffer_bueiro: float = BUFFER_BUEIRO_M,
    ) -> dict[str, gpd.GeoDataFrame]:
        """Gera dicionário de polígonos de buffers de exclusão rígida para a Matriz de Decisão."""
        buffers: dict[str, gpd.GeoDataFrame] = {}

        if self.postes is not None and not self.postes.empty:
            buffers["poste"] = generate_exclusion_buffers(
                self.postes, buffer_radius_m=buffer_poste
            )

        if self.bueiro is not None and not self.bueiro.empty:
            buffers["bueiro"] = generate_exclusion_buffers(
                self.bueiro, buffer_radius_m=buffer_bueiro
            )

        if self.fiacao is not None and not self.fiacao.empty:
            buffers["fiacao"] = generate_exclusion_buffers(
                self.fiacao, buffer_radius_m=buffer_fiacao
            )

        if self.tubulacao is not None and not self.tubulacao.empty:
            buffers["tubulacao"] = generate_exclusion_buffers(
                self.tubulacao, buffer_radius_m=buffer_tubulacao
            )

        if self.gas is not None and not self.gas.empty:
            buffers["gas"] = generate_exclusion_buffers(
                self.gas, buffer_radius_m=buffer_gas
            )

        return buffers

    def build_infra_lines(
        self, target_crs: str = DEFAULT_CRS
    ) -> gpd.GeoDataFrame | None:
        """Consolida camadas lineares com atributo tipo_rede para visualização cartográfica."""
        infra_lines_list: list[gpd.GeoDataFrame] = []
        if self.tensao_bt is not None and not self.tensao_bt.empty:
            c = self.tensao_bt.copy()
            c["tipo_rede"] = "BT"
            infra_lines_list.append(c[["geometry", "tipo_rede"]])
        if self.tensao_mt is not None and not self.tensao_mt.empty:
            c = self.tensao_mt.copy()
            c["tipo_rede"] = "MT"
            infra_lines_list.append(c[["geometry", "tipo_rede"]])
        if self.agua is not None and not self.agua.empty:
            c = self.agua.copy()
            c["tipo_rede"] = "Agua"
            infra_lines_list.append(c[["geometry", "tipo_rede"]])
        if self.esgoto is not None and not self.esgoto.empty:
            c = self.esgoto.copy()
            c["tipo_rede"] = "Esgoto"
            infra_lines_list.append(c[["geometry", "tipo_rede"]])
        if self.gas is not None and not self.gas.empty:
            c = self.gas.copy()
            c["tipo_rede"] = "Gas"
            infra_lines_list.append(c[["geometry", "tipo_rede"]])

        if infra_lines_list:
            return gpd.GeoDataFrame(
                pd.concat(infra_lines_list, ignore_index=True), crs=target_crs
            )
        return None

    def build_infra_points(
        self, target_crs: str = DEFAULT_CRS
    ) -> gpd.GeoDataFrame | None:
        """Consolida camadas pontuais com atributo tipo_elemento para visualização cartográfica."""
        infra_points_list: list[gpd.GeoDataFrame] = []
        if self.postes is not None and not self.postes.empty:
            p = self.postes.copy()
            p["tipo_elemento"] = "Poste"
            infra_points_list.append(p[["geometry", "tipo_elemento"]])
        if self.bueiro is not None and not self.bueiro.empty:
            b = self.bueiro.copy()
            b["tipo_elemento"] = "Bueiro"
            infra_points_list.append(b[["geometry", "tipo_elemento"]])

        if infra_points_list:
            return gpd.GeoDataFrame(
                pd.concat(infra_points_list, ignore_index=True), crs=target_crs
            )
        return None


def load_infrastructure(
    paths: dict[str, Any],
    expected_crs: str = DEFAULT_CRS,
) -> InfraLayers:
    """
    Realiza a leitura única de todas as camadas de infraestrutura cinza urbana (M4, M5).

    Args:
        paths: Dicionário contendo os caminhos das camadas (retornado por resolve_municipality_data_paths).
        expected_crs: CRS métrico para reprojeção das camadas.

    Returns:
        Instância de InfraLayers contendo os GeoDataFrames prontos para análise.
    """
    postes = load_layer_safely(paths.get("postes_gpkg"), "postes", expected_crs=expected_crs)
    bt = load_layer_safely(paths.get("tensao_bt_gpkg"), "tensao_bt", expected_crs=expected_crs)
    mt = load_layer_safely(paths.get("tensao_mt_gpkg"), "tensao_mt", expected_crs=expected_crs)
    agua = load_layer_safely(paths.get("agua_gpkg"), "agua", expected_crs=expected_crs)
    esgoto = load_layer_safely(paths.get("esgoto_gpkg"), "esgoto", expected_crs=expected_crs)
    gas = load_layer_safely(paths.get("gas_gpkg"), "gas", expected_crs=expected_crs)
    bueiro = load_layer_safely(paths.get("bueiro_gpkg"), "bueiro", expected_crs=expected_crs)

    return InfraLayers(
        postes=postes,
        tensao_bt=bt,
        tensao_mt=mt,
        agua=agua,
        esgoto=esgoto,
        gas=gas,
        bueiro=bueiro,
    )
