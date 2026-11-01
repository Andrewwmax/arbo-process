"""
Módulo de Definição Centralizada de Nomes de Colunas e Contratos entre Estágios.

Centraliza constantes para todos os atributos tabulares e espaciais utilizados
ao longo do pipeline (Etapas 1 a 5), incluindo validação estrita de esquemas
de entrada e saída para prevenir falhas silenciosas e desvios de contrato.
"""

from collections.abc import Sequence

import geopandas as gpd
import pandas as pd

from src.validation.schema_validator import validate_required_columns

# =============================================================================
# 1. Colunas Espaciais e Geometria
# =============================================================================
COL_GEOMETRY: str = "geometry"

# =============================================================================
# 2. Etapa 2: Pixels Vagos / Centroides Candidatos
# =============================================================================
COL_LARGURA_CALCADA: str = "largura_calcada_m"
COL_LARGURA_M: str = "largura_m"
COL_NDVI: str = "ndvi"
COL_INDICE_VEGETACAO: str = "indice_vegetacao"
COL_TIPO_INDICE: str = "tipo_indice"
COL_CLUSTER_ID: str = "cluster_id"

# =============================================================================
# 3. Etapa 3: Métrica Espacial de Aptidão (ME_p)
# =============================================================================
COL_D_P: str = "d_p"
COL_D_RE: str = "d_re"
COL_ME_P: str = "me_p"

# =============================================================================
# 4. Etapa 4: Matriz de Decisão e Buffers de Exclusão (2D/3D)
# =============================================================================
COL_ME_P_BRUTO: str = "me_p_bruto"
COL_COLISAO_POSTE: str = "colisao_poste"
COL_COLISAO_FIACAO: str = "colisao_fiacao"
COL_COLISAO_TUBULACAO: str = "colisao_tubulacao"
COL_COLISAO_GAS: str = "colisao_gas"
COL_COLISAO_BUEIRO: str = "colisao_bueiro"
COL_D_TUBULACAO: str = "d_tubulacao"
COL_D_BUEIRO: str = "d_bueiro"
COL_FIACAO_PRESENTE: str = "fiacao_presente"
COL_TUBULACAO_PROXIMA: str = "tubulacao_proxima"
COL_BUEIRO_PROXIMO: str = "bueiro_proximo"

# =============================================================================
# 5. Etapa 5: Seleção Botânica de Espécies Ideais
# =============================================================================
COL_COVA_ID: str = "cova_id"
COL_QTD_ESPECIES_APTAS: str = "qtd_especies_aptas"
COL_LISTA_ESPECIES_APTAS: str = "lista_especies_aptas"
COL_ESPECIE_OPCAO_1: str = "especie_opcao_1"
COL_ESPECIE_OPCAO_2: str = "especie_opcao_2"
COL_ESPECIE_OPCAO_3: str = "especie_opcao_3"
COL_ESPECIE_OPCAO_4: str = "especie_opcao_4"
COL_ESPECIE_OPCAO_5: str = "especie_opcao_5"
COL_ESPECIE_RECOMENDADA: str = "especie_recomendada"
COL_NOME_POPULAR: str = "nome_popular"
COL_NOME_CIENTIFICO: str = "nome_cientifico"
COL_PORTE_RECOMENDADO: str = "porte_recomendado"
COL_ESPECIE_IDEAL: str = "especie_ideal"
COL_ESPECIE_SEGUNDA_OPCAO: str = "especie_segunda_opcao"
COL_SCORE_RANKING_ESPECIE: str = "score_ranking_especie"

# Rótulos Canônicos para Covas Aptas sem Espécie Compatível Imediata
LABEL_ESPECIE_EM_ANALISE: str = "Espécie em análise"
LABEL_PORTE_EM_ANALISE: str = "Em análise"

# =============================================================================
# 6. Atributos da Base Silvicultural (df_species)
# =============================================================================
COL_SP_ALTURA_MAX: str = "dimensoes_altura_maxima_comum_m"
COL_SP_TIPO_RAIZ: str = "infraestrutura_tipo_de_raiz"
COL_SP_FORMATO_COPA: str = "morfologia_formato_da_copa"
COL_SP_DAP_MAX: str = "dimensoes_dap_maximo_diametro_cm"
COL_SP_BIFURCACAO: str = "infraestrutura_altura_da_primeira_bifurcacao_m"
COL_SP_TOLERANCIA_PODA: str = "manejo_urbano_tolerancia_a_poda"
COL_SP_ESPINHOS: str = "seguranca_presenca_de_espinhos_aculeos"
COL_SP_TOXICIDADE: str = "seguranca_alergenicidade_toxicidade"
COL_SP_COMPRIMENTO_FRUTO: str = "fruto_comprimento_do_fruto_mm"
COL_SP_TIPO_FOLHAGEM: str = "morfologia_tipo_de_folhagem"
COL_SP_NOME_POPULAR: str = "identificacao_nome_popular"
COL_SP_NOME_CIENTIFICO: str = "identificacao_especie_cientifico"
COL_SP_ATRACAO_FAUNA: str = "ecologia_local_atracao_de_fauna"
COL_SP_RITMO_CRESCIMENTO: str = "manejo_urbano_ritmo_de_crescimento"
COL_SP_VALOR_ORNAMENTAL: str = "estetica_valor_ornamental"
COL_SP_RESIDUOS_FRUTOS: str = "manejo_urbano_residuos_frutos_sujeira"
COL_SP_SCORE_RANKING: str = "score_ranking"

# Colunas silviculturais utilizadas para aplicação das regras botânicas de seleção
# Linhas com valores nulos nestes atributos são proibidas de seleção
BOTANICAL_RULE_REQUIRED_COLUMNS: tuple[str, ...] = (
    COL_SP_NOME_CIENTIFICO,
    COL_SP_NOME_POPULAR,
    COL_SP_ALTURA_MAX,
    COL_SP_TIPO_RAIZ,
    COL_SP_FORMATO_COPA,
    COL_SP_DAP_MAX,
    COL_SP_ESPINHOS,
    COL_SP_TOXICIDADE,
    COL_SP_TIPO_FOLHAGEM,
)

# =============================================================================
# 7. Contratos de Entrada e Saída por Estágio
# =============================================================================
STAGE2_REQUIRED_OUTPUT_COLUMNS: list[str] = [
    COL_GEOMETRY,
    COL_LARGURA_CALCADA,
]

STAGE3_REQUIRED_INPUT_COLUMNS: list[str] = [
    COL_GEOMETRY,
    COL_LARGURA_CALCADA,
]

STAGE3_REQUIRED_OUTPUT_COLUMNS: list[str] = [
    COL_GEOMETRY,
    COL_LARGURA_CALCADA,
    COL_D_P,
    COL_D_RE,
    COL_ME_P,
]

STAGE4_REQUIRED_INPUT_COLUMNS: list[str] = [
    COL_GEOMETRY,
    COL_LARGURA_CALCADA,
    COL_D_P,
    COL_D_RE,
    COL_ME_P,
]

STAGE4_REQUIRED_OUTPUT_COLUMNS: list[str] = [
    COL_GEOMETRY,
    COL_LARGURA_CALCADA,
    COL_ME_P,
    COL_ME_P_BRUTO,
]

STAGE5_REQUIRED_INPUT_COLUMNS: list[str] = [
    COL_GEOMETRY,
    COL_LARGURA_CALCADA,
    COL_ME_P,
]

STAGE5_REQUIRED_OUTPUT_COLUMNS: list[str] = [
    COL_GEOMETRY,
    COL_COVA_ID,
    COL_QTD_ESPECIES_APTAS,
    COL_ESPECIE_RECOMENDADA,
]

SPECIES_DF_MINIMUM_COLUMNS: list[str] = [
    COL_SP_ALTURA_MAX,
    COL_SP_TIPO_RAIZ,
    COL_SP_FORMATO_COPA,
]


def validate_stage_columns(
    df: gpd.GeoDataFrame | pd.DataFrame,
    required_columns: Sequence[str],
    stage_name: str,
) -> bool:
    """
    Valida se o DataFrame/GeoDataFrame possui as colunas exigidas para a etapa.

    Args:
        df: DataFrame ou GeoDataFrame a ser validado.
        required_columns: Coleção de nomes de colunas exigidas.
        stage_name: Nome legível da etapa para mensagens de log e exceção.

    Returns:
        True se todas as colunas estiverem presentes.

    Raises:
        ValueError: Se alguma coluna estiver ausente.
    """
    try:
        return validate_required_columns(df, list(required_columns))
    except ValueError as exc:
        raise ValueError(f"[{stage_name}] Inconsistência de colunas: {exc}") from exc
