"""
Módulo de Configuração Global do Modelo de Arborização Urbana (arbo-process).

Centraliza todas as variáveis do sistema lendo preferencialmente de variáveis de ambiente (prefixo ARBO_*)
com fallbacks documentalmente tipados.
"""

import os
from pathlib import Path
from typing import TypeVar, Type

try:
    from dotenv import load_dotenv
    env_path = Path(__file__).resolve().parent.parent / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)
    else:
        load_dotenv()
except ImportError:
    pass

T = TypeVar("T", int, float, str, bool)


def get_env(key: str, default: T, cast_type: Type[T] = str) -> T:
    """
    Lê uma variável de ambiente realizando a conversão de tipo e aplicando fallback padrão.
    """
    val = os.getenv(key)
    if val is None or str(val).strip() == "":
        return default
    if cast_type is bool:
        return str(val).lower() in ("true", "1", "yes")
    return cast_type(val)


# Sistema de Referência de Coordenadas Padrão (SIRGAS 2000 / UTM zone 24S)
DEFAULT_CRS: str = get_env("ARBO_DEFAULT_CRS", "EPSG:31984", str)

# Definição e Seleção do Índice Espectral de Vegetação
AVAILABLE_SPECTRAL_INDICES: list[str] = ["NDVI", "SAVI", "OSAVI", "MSAVI"]
DEFAULT_SPECTRAL_INDEX: str = get_env("ARBO_SPECTRAL_INDEX", "NDVI", str).upper()

# Filtro e Corte Genérico do Limiar do Índice de Vegetação (Ex: NDVI, SAVI, OSAVI, MSAVI)
MAX_NDVI_THRESHOLD: float = get_env("ARBO_MAX_NDVI", 0.3, float)
MAX_INDEX_THRESHOLD: float = get_env(
    "ARBO_MAX_INDEX_THRESHOLD",
    get_env("ARBO_MAX_VEGETATION_INDEX", MAX_NDVI_THRESHOLD, float),
    float,
)
MAX_VEGETATION_INDEX_THRESHOLD: float = MAX_INDEX_THRESHOLD

# Caminhos Explícitos Customizados Opcionais (Overrides)
CUSTOM_VEGETATION_RASTER_PATH: str = get_env("ARBO_CUSTOM_VEGETATION_RASTER_PATH", "", str)
CUSTOM_SIDEWALK_VECTOR_PATH: str = get_env("ARBO_CUSTOM_SIDEWALK_VECTOR_PATH", "", str)
CUSTOM_SPECIES_CSV_PATH: str = get_env("ARBO_CUSTOM_SPECIES_CSV_PATH", "", str)

# Parâmetros de Geometria e Largura de Calçadas
MIN_SIDEWALK_WIDTH: float = get_env("ARBO_MIN_SIDEWALK_WIDTH", 1.5, float)
IDEAL_SIDEWALK_WIDTH: float = get_env("ARBO_IDEAL_SIDEWALK_WIDTH", 2.5, float)
SAMPLE_DISTANCE: float = get_env("ARBO_SAMPLE_DISTANCE", 2.0, float)

# Parâmetros Específicos do Módulo width_analysis (prefixo ARBO_EXTRA_ANALISES_*)
EXTRA_SAMPLE_DISTANCE: float = get_env("ARBO_EXTRA_ANALISES_SAMPLE_DISTANCE", SAMPLE_DISTANCE, float)
EXTRA_CROSS_SECTION_LENGTH: float = get_env("ARBO_EXTRA_ANALISES_CROSS_SECTION_LENGTH", 100.0, float)
EXTRA_SIMPLIFY_TOLERANCE: float = get_env("ARBO_EXTRA_ANALISES_SIMPLIFY_TOLERANCE", 0.05, float)
EXTRA_TANGENT_WINDOW: float = get_env("ARBO_EXTRA_ANALISES_TANGENT_WINDOW", 0.25, float)
EXTRA_MINIMUM_BRANCH_LENGTH: float = get_env("ARBO_EXTRA_ANALISES_MINIMUM_BRANCH_LENGTH", 3.0, float)

# Pesos Globais da Métrica Espacial (ME_p) - A soma deve ser estritamente 1.0
WEIGHT_SIDEWALK_WIDTH: float = get_env("ARBO_WEIGHT_SIDEWALK_WIDTH", 0.40, float)  # w1: Peso L_c
WEIGHT_POST_DISTANCE: float = get_env("ARBO_WEIGHT_POST_DISTANCE", 0.30, float)    # w2: Peso D_p
WEIGHT_POWERLINE_DIST: float = get_env("ARBO_WEIGHT_POWERLINE_DIST", 0.30, float)   # w3: Peso D_re

# Limiares Regulamentares em Metros (Normalização 0 a 1)
LIMIAR_MIN_CALCADA: float = get_env("ARBO_LIMIAR_MIN_CALCADA", 1.5, float)
LIMIAR_IDEAL_CALCADA: float = get_env("ARBO_LIMIAR_IDEAL_CALCADA", 2.5, float)

LIMIAR_MIN_POSTE: float = get_env("ARBO_LIMIAR_MIN_POSTE", 1.5, float)
LIMIAR_IDEAL_POSTE: float = get_env("ARBO_LIMIAR_IDEAL_POSTE", 5.0, float)

LIMIAR_MIN_FIACAO: float = get_env("ARBO_LIMIAR_MIN_FIACAO", 1.5, float)
LIMIAR_IDEAL_FIACAO: float = get_env("ARBO_LIMIAR_IDEAL_FIACAO", 3.0, float)

# Raios dos Buffers de Exclusão Rígida em Metros (C_i = 0)
BUFFER_POSTE_M: float = get_env("ARBO_BUFFER_POSTE", 1.5, float)
BUFFER_FIACAO_M: float = get_env("ARBO_BUFFER_FIACAO", 1.5, float)
BUFFER_TUBULACAO_M: float = get_env("ARBO_BUFFER_TUBULACAO", 1.0, float)
BUFFER_BUEIRO_M: float = get_env("ARBO_BUFFER_BUEIRO", 5.0, float)

# Parâmetros de Agrupamento Espacial por Densidade (DBSCAN)
DBSCAN_RADIUS_M: float = get_env("ARBO_DBSCAN_RADIUS", 20.0, float)

# Tamanho da Janela Focal para Mapa de Prioridade Arbórea (priority_heatmap)
FOCAL_WINDOW_SIZE: int = get_env("ARBO_FOCAL_WINDOW_SIZE", 15, int)

# Controle de Exportação Automática de Imagens PNG de Artefatos Cartográficos
EXPORT_MAP_IMAGES: bool = get_env("ARBO_EXPORT_MAP_IMAGES", True, bool)


def get_output_dir(subfolder: str) -> Path:
    """Retorna o caminho absoluto do diretório de artefatos de saída em 04_Codigo_e_Processamento/02_Outputs_Produtos/."""
    base_output = Path(__file__).resolve().parent.parent.parent.parent / "02_Outputs_Produtos"
    target = base_output / subfolder
    target.mkdir(parents=True, exist_ok=True)
    return target


def validate_weights(
    w1: float = WEIGHT_SIDEWALK_WIDTH,
    w2: float = WEIGHT_POST_DISTANCE,
    w3: float = WEIGHT_POWERLINE_DIST,
) -> bool:
    """Valida se a soma dos pesos globais da Métrica Espacial é estritamente 1.0."""
    total = w1 + w2 + w3
    if round(total, 6) != 1.0:
        raise ValueError(
            f"Erro de configuração: A soma dos pesos deve ser 1.0. Soma atual: {total}"
        )
    return True
