"""
Registro Declarativo de Camadas de Infraestrutura Urbana (Item 3.06 / A8).

Centraliza a especificação de camadas vetoriais de restrição física,
incluindo regras de busca de arquivos, buffers de exclusão, tipos
geométricos e metadados para visualização e estatísticas.
"""

from dataclasses import dataclass

from src.config import (
    BUFFER_BUEIRO_M,
    BUFFER_FIACAO_M,
    BUFFER_GAS_M,
    BUFFER_POSTE_M,
    BUFFER_TUBULACAO_M,
    KEYWORDS_AGUA,
    KEYWORDS_BUEIRO,
    KEYWORDS_ESGOTO,
    KEYWORDS_GAS,
    KEYWORDS_POSTE,
    KEYWORDS_TENSAO_BT,
    KEYWORDS_TENSAO_MT,
)


@dataclass(frozen=True)
class InfraLayerSpec:
    """
    Especificação declarativa de uma camada de infraestrutura cinza.

    Attributes:
        key: Identificador único da camada (ex: 'postes', 'gas').
        path_key: Chave utilizada no dicionário paths resolvido (ex: 'postes_gpkg').
        keywords: Lista de palavras-chave para busca em diretório.
        geometry_type: Tipo geométrico esperado ('point' ou 'line').
        category: Categoria funcional da infraestrutura ('eletrica', 'tubulacao', 'gas', 'drenagem').
        description: Descrição técnica legível da camada.
        buffer_key: Chave correspondente no buffers_dict da Matriz de Decisão (se aplicável).
        buffer_env: Nome da variável de ambiente para raio de buffer (se aplicável).
        default_buffer: Valor padrão do raio de buffer em metros.
        tipo_elemento: Valor da coluna tipo_elemento para feições pontuais consolidadas.
        tipo_rede: Valor da coluna tipo_rede para feições lineares consolidadas.
    """

    key: str
    path_key: str
    keywords: list[str]
    geometry_type: str
    category: str
    description: str
    buffer_key: str | None = None
    buffer_env: str | None = None
    default_buffer: float | None = None
    tipo_elemento: str | None = None
    tipo_rede: str | None = None


INFRA_LAYER_SPECS: list[InfraLayerSpec] = [
    InfraLayerSpec(
        key="postes",
        path_key="postes_gpkg",
        keywords=KEYWORDS_POSTE,
        buffer_key="poste",
        buffer_env="ARBO_BUFFER_POSTE_M",
        default_buffer=BUFFER_POSTE_M,
        geometry_type="point",
        category="eletrica",
        description="Postes de distribuição e iluminação pública",
        tipo_elemento="Poste",
    ),
    InfraLayerSpec(
        key="tensao_bt",
        path_key="tensao_bt_gpkg",
        keywords=KEYWORDS_TENSAO_BT,
        buffer_key="fiacao",
        buffer_env="ARBO_BUFFER_FIACAO_M",
        default_buffer=BUFFER_FIACAO_M,
        geometry_type="line",
        category="eletrica",
        description="Rede aérea de baixa tensão (BT)",
        tipo_rede="BT",
    ),
    InfraLayerSpec(
        key="tensao_mt",
        path_key="tensao_mt_gpkg",
        keywords=KEYWORDS_TENSAO_MT,
        buffer_key="fiacao",
        buffer_env="ARBO_BUFFER_FIACAO_M",
        default_buffer=BUFFER_FIACAO_M,
        geometry_type="line",
        category="eletrica",
        description="Rede aérea de média tensão (MT)",
        tipo_rede="MT",
    ),
    InfraLayerSpec(
        key="agua",
        path_key="agua_gpkg",
        keywords=KEYWORDS_AGUA,
        buffer_key="tubulacao",
        buffer_env="ARBO_BUFFER_TUBULACAO_M",
        default_buffer=BUFFER_TUBULACAO_M,
        geometry_type="line",
        category="tubulacao",
        description="Rede subterrânea de distribuição de água",
        tipo_rede="Agua",
    ),
    InfraLayerSpec(
        key="esgoto",
        path_key="esgoto_gpkg",
        keywords=KEYWORDS_ESGOTO,
        buffer_key="tubulacao",
        buffer_env="ARBO_BUFFER_TUBULACAO_M",
        default_buffer=BUFFER_TUBULACAO_M,
        geometry_type="line",
        category="tubulacao",
        description="Rede subterrânea de coleta de esgoto",
        tipo_rede="Esgoto",
    ),
    InfraLayerSpec(
        key="gas",
        path_key="gas_gpkg",
        keywords=KEYWORDS_GAS,
        buffer_key="gas",
        buffer_env="ARBO_BUFFER_GAS_M",
        default_buffer=BUFFER_GAS_M,
        geometry_type="line",
        category="gas",
        description="Rede subterrânea de gás canalizado",
        tipo_rede="Gas",
    ),
    InfraLayerSpec(
        key="bueiro",
        path_key="bueiro_gpkg",
        keywords=KEYWORDS_BUEIRO,
        buffer_key="bueiro",
        buffer_env="ARBO_BUFFER_BUEIRO_M",
        default_buffer=BUFFER_BUEIRO_M,
        geometry_type="point",
        category="drenagem",
        description="Bueiros e pontos de captação de drenagem pluvial",
        tipo_elemento="Bueiro",
    ),
]


def get_infra_spec(key: str) -> InfraLayerSpec | None:
    """Busca especificação de camada por chave única."""
    for spec in INFRA_LAYER_SPECS:
        if spec.key == key:
            return spec
    return None
