"""
Módulo de Configuração Global do Modelo de Arborização Urbana (arbo-process).

Centraliza todas as variáveis do sistema lendo preferencialmente de variáveis de ambiente (prefixo ARBO_*)
com fallbacks documentalmente tipados.
"""

import warnings
import os
from pathlib import Path
from typing import TypeVar, Type, List, Dict, Optional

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


def _parse_list(val: str) -> List[str]:
    """Auxiliar para converter strings separadas por vírgula em listas limpas."""
    return [x.strip() for x in val.split(",") if x.strip()]


# ------------------------------------------------------------------------------
# 1. DIRETÓRIOS BASE ABSOLUTOS
# ------------------------------------------------------------------------------
DEFAULT_DATA_DIR = Path(__file__).resolve().parent.parent.parent.parent / "03_Dados_e_Bases"
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent.parent.parent.parent / "02_Outputs_Produtos"

DATA_DIR: Path = Path(get_env("ARBO_DATA_DIR", str(DEFAULT_DATA_DIR), str))
OUTPUT_DIR: Path = Path(get_env("ARBO_OUTPUT_DIR", str(DEFAULT_OUTPUT_DIR), str))

# ------------------------------------------------------------------------------
# 2. LOCAIS DE ESTUDO (CIDADE + BAIRRO)
# ------------------------------------------------------------------------------
LOCATIONS_LIST_RAW: str = get_env(
    "ARBO_LOCATIONS",
    "colatina_saosilvano,linhares_shell,saomateus_litoraneo,vitoria_ilhadofrade",
    str,
)
AVAILABLE_LOCATIONS: List[str] = _parse_list(LOCATIONS_LIST_RAW)
DEFAULT_LOCATION: str = get_env("ARBO_DEFAULT_LOCATION", "saomateus_litoraneo", str)
SUBDIR_CONTEXTO_REGIONAL: str = get_env("ARBO_SUBDIR_CONTEXTO_REGIONAL", "contexto_regional", str)

# Mapeamento de aliases simplificados (ex: colatina -> colatina_saosilvano)
LOCATION_ALIASES: Dict[str, str] = {
    "colatina": "colatina_saosilvano",
    "linhares": "linhares_shell",
    "saomateus": "saomateus_litoraneo",
    "sao_mateus": "saomateus_litoraneo",
    "vitoria": "vitoria_ilhadofrade",
    "colatina_saosilvano": "colatina_saosilvano",
    "linhares_shell": "linhares_shell",
    "saomateus_litoraneo": "saomateus_litoraneo",
    "vitoria_ilhadofrade": "vitoria_ilhadofrade",
}

# Prefixo do satélite CBERS-4A por local
LOCATION_PREFIX_MAP: Dict[str, str] = {
    "colatina_saosilvano": "COL",
    "linhares_shell": "LIN",
    "saomateus_litoraneo": "SM",
    "vitoria_ilhadofrade": "VIX",
    "colatina": "COL",
    "linhares": "LIN",
    "saomateus": "SM",
    "sao_mateus": "SM",
    "vitoria": "VIX",
}

# ------------------------------------------------------------------------------
# 3. CONTROLE DE EXPORTAÇÃO DE COMPARATIVOS E ESTATÍSTICAS
# ------------------------------------------------------------------------------
EXPORT_COMPARATIVES: bool = get_env("ARBO_EXPORT_COMPARATIVES", False, bool)
EXPORT_STATISTICS_LATEX: bool = get_env("ARBO_EXPORT_STATISTICS_LATEX", False, bool)

# ------------------------------------------------------------------------------
# 4. REFERENCIAL CARTOGRÁFICO E PROJEÇÃO
# ------------------------------------------------------------------------------
DEFAULT_CRS: str = get_env("ARBO_DEFAULT_CRS", "EPSG:31984", str)

# ------------------------------------------------------------------------------
# 5. SELEÇÃO DO ÍNDICE ESPECTRAL E FILTROS RASTER (ETAPA 2)
# ------------------------------------------------------------------------------
AVAILABLE_SPECTRAL_INDICES: List[str] = ["NDVI", "SAVI", "OSAVI", "MSAVI"]
DEFAULT_SPECTRAL_INDEX: str = get_env("ARBO_SPECTRAL_INDEX", "NDVI", str).upper()

MAX_NDVI_THRESHOLD: float = get_env("ARBO_MAX_NDVI", 0.3, float)
MAX_INDEX_THRESHOLD: float = get_env(
    "ARBO_MAX_INDEX_THRESHOLD",
    get_env("ARBO_MAX_VEGETATION_INDEX", MAX_NDVI_THRESHOLD, float),
    float,
)
MAX_VEGETATION_INDEX_THRESHOLD: float = MAX_INDEX_THRESHOLD

# Bandas CBERS-4A e Normalização
DEFAULT_BAND_RED: int = get_env("ARBO_BAND_RED", 3, int)
DEFAULT_BAND_NIR: int = get_env("ARBO_BAND_NIR", 4, int)
DEFAULT_NORMALIZATION_METHOD: str = get_env("ARBO_NORMALIZATION_METHOD", "theoretical", str)

# Caminhos Explícitos Customizados Opcionais (Overrides)
CUSTOM_VEGETATION_RASTER_PATH: str = get_env("ARBO_CUSTOM_VEGETATION_RASTER_PATH", "", str)
CUSTOM_FUSED_RASTER_PATH: str = get_env(
    "ARBO_CUSTOM_FUSED_RASTER_PATH",
    get_env("ARBO_FUSED_RASTER_PATH", "", str),
    str,
)
CUSTOM_SIDEWALK_VECTOR_PATH: str = get_env("ARBO_CUSTOM_SIDEWALK_VECTOR_PATH", "", str)
CUSTOM_SPECIES_CSV_PATH: str = get_env("ARBO_CUSTOM_SPECIES_CSV_PATH", "", str)

# ------------------------------------------------------------------------------
# 6. CONFIGURAÇÃO DE BUSCA DE ARQUIVOS POR ITEM / SUBPASTA
# ------------------------------------------------------------------------------
KEYWORDS_CALCADA: List[str] = _parse_list(
    get_env(
        "ARBO_KEYWORDS_CALCADA",
        "calcada/calcada_real.gpkg,calcada/*calcada*.gpkg,calcada/*.gpkg,calcada,calçada",
        str,
    )
)
KEYWORDS_POSTE: List[str] = _parse_list(
    get_env("ARBO_KEYWORDS_POSTE", "postes/postes_real.gpkg,postes/*.gpkg,poste,postes", str)
)
KEYWORDS_TENSAO_BT: List[str] = _parse_list(
    get_env(
        "ARBO_KEYWORDS_TENSAO_BT",
        "fiacao/baixa_tensao.gpkg,fiacao/*baixa*.gpkg,baixa,secundaria,tensao baixa,tensão baixa",
        str,
    )
)
KEYWORDS_TENSAO_MT: List[str] = _parse_list(
    get_env(
        "ARBO_KEYWORDS_TENSAO_MT",
        "fiacao/media_tensao.gpkg,fiacao/*media*.gpkg,media,média,primaria,tensao media,tensão média",
        str,
    )
)
KEYWORDS_ESGOTO: List[str] = _parse_list(
    get_env("ARBO_KEYWORDS_ESGOTO", "esgoto/esgoto_real.gpkg,esgoto/*.gpkg,esgoto", str)
)
KEYWORDS_AGUA: List[str] = _parse_list(
    get_env("ARBO_KEYWORDS_AGUA", "agua/agua_real.gpkg,agua/*.gpkg,agua,água", str)
)
KEYWORDS_GAS: List[str] = _parse_list(
    get_env(
        "ARBO_KEYWORDS_GAS",
        "ruas/*Gas*.gpkg,*Gas*.gpkg,*gas*.gpkg,gas,gás",
        str,
    )
)
KEYWORDS_BUEIRO: List[str] = _parse_list(
    get_env("ARBO_KEYWORDS_BUEIRO", "bueiro/bueiro_real.gpkg,bueiro/*.gpkg,bueiro,drenagem", str)
)
KEYWORDS_BAIRRO: List[str] = _parse_list(
    get_env("ARBO_KEYWORDS_BAIRRO", "bairro/bairro_real.gpkg,bairro/*.gpkg,aoi/*.gpkg,bairro,aoi", str)
)
KEYWORDS_ESPECIES: List[str] = _parse_list(
    get_env(
        "ARBO_KEYWORDS_ESPECIES",
        "especies/especies_real.csv,especies/*.csv,colatina_especies.csv,especies,especie",
        str,
    )
)
KEYWORDS_RASTER: List[str] = _parse_list(
    get_env(
        "ARBO_KEYWORDS_RASTER",
        "indice/NDVI/*.tif,indice/SAVI/*.tif,indice/OSAVI/*.tif,indice/MSAVI/*.tif,indice/*/*.tif,NDVI/*.tif,SAVI/*.tif,OSAVI/*.tif,MSAVI/*.tif,raster/*.tif,*.tif",
        str,
    )
)
KEYWORDS_FUSED_RASTER: List[str] = _parse_list(
    get_env(
        "ARBO_KEYWORDS_FUSED_RASTER",
        "raster/*.tif,raster/*.tiff,*.tif",
        str,
    )
)
EXCLUDE_KEYWORDS: List[str] = _parse_list(get_env("ARBO_EXCLUDE_KEYWORDS", "_new, - new,.aux.xml", str))

# ------------------------------------------------------------------------------
# 7. SUBDIRETÓRIOS DE SAÍDA MAPEADOS
# ------------------------------------------------------------------------------
OUTPUT_SUBDIR_INDICES: str = get_env("ARBO_OUTPUT_SUBDIR_INDICES", "01_Indices_Vegetacao", str)
OUTPUT_SUBDIR_VAGOS: str = get_env("ARBO_OUTPUT_SUBDIR_VAGOS", "01_Pixels_Vagos", str)
OUTPUT_SUBDIR_METRICA: str = get_env("ARBO_OUTPUT_SUBDIR_METRICA", "02_Metrica_Espacial", str)
OUTPUT_SUBDIR_MATRIZ: str = get_env("ARBO_OUTPUT_SUBDIR_MATRIZ", "03_Matriz_Decisao", str)
OUTPUT_SUBDIR_ESPECIES: str = get_env("ARBO_OUTPUT_SUBDIR_ESPECIES", "04_Selecao_Especies", str)
OUTPUT_SUBDIR_IMAGENS: str = get_env("ARBO_OUTPUT_SUBDIR_IMAGENS", "05_Imagens_Artefatos", str)
OUTPUT_SUBDIR_COMPARATIVOS: str = get_env("ARBO_OUTPUT_SUBDIR_COMPARATIVOS", "06_Comparativos_Indices", str)

# ------------------------------------------------------------------------------
# 8. PARÂMETROS DE GEOMETRIA E LARGURA DE CALÇADAS
# ------------------------------------------------------------------------------
MIN_SIDEWALK_WIDTH: float = get_env("ARBO_MIN_SIDEWALK_WIDTH", 1.5, float)
IDEAL_SIDEWALK_WIDTH: float = get_env("ARBO_IDEAL_SIDEWALK_WIDTH", 2.5, float)
SAMPLE_DISTANCE: float = get_env("ARBO_SAMPLE_DISTANCE", 2.0, float)
SIDEWALK_MIN_REAL_WIDTH: float = get_env("ARBO_SIDEWALK_MIN_REAL_WIDTH", 1.0, float)
SIDEWALK_MIN_ACCESSIBLE_WIDTH: float = get_env("ARBO_SIDEWALK_MIN_ACCESSIBLE_WIDTH", MIN_SIDEWALK_WIDTH, float)

# Parâmetros Específicos do Módulo width_analysis (prefixo ARBO_EXTRA_ANALISES_*)
EXTRA_SAMPLE_DISTANCE: float = get_env("ARBO_EXTRA_ANALISES_SAMPLE_DISTANCE", SAMPLE_DISTANCE, float)
EXTRA_CROSS_SECTION_LENGTH: float = get_env("ARBO_EXTRA_ANALISES_CROSS_SECTION_LENGTH", 100.0, float)
EXTRA_SIMPLIFY_TOLERANCE: float = get_env("ARBO_EXTRA_ANALISES_SIMPLIFY_TOLERANCE", 0.05, float)
EXTRA_TANGENT_WINDOW: float = get_env("ARBO_EXTRA_ANALISES_TANGENT_WINDOW", 0.25, float)
EXTRA_MINIMUM_BRANCH_LENGTH: float = get_env("ARBO_EXTRA_ANALISES_MINIMUM_BRANCH_LENGTH", 3.0, float)
EXTRA_MAX_WIDTH: float = get_env("ARBO_EXTRA_ANALISES_MAX_WIDTH", 6.0, float)
EXTRA_SPIKE_RATIO: float = get_env("ARBO_EXTRA_ANALISES_SPIKE_RATIO", 2.0, float)
EXTRA_SPIKE_DIFF: float = get_env("ARBO_EXTRA_ANALISES_SPIKE_DIFF", 1.5, float)
EXTRA_MIN_WIDTH: float = get_env("ARBO_EXTRA_ANALISES_MIN_WIDTH", 0.0, float)
EXTRA_WINDOW_DISTANCE: float = get_env("ARBO_EXTRA_ANALISES_WINDOW_DISTANCE", 6.0, float)

# ------------------------------------------------------------------------------
# 9. PESOS GLOBAIS DA MÉTRICA ESPACIAL (ME_p) — SOMA = 1.0
# ------------------------------------------------------------------------------
WEIGHT_SIDEWALK_WIDTH: float = get_env("ARBO_WEIGHT_SIDEWALK_WIDTH", 0.40, float)  # w1: Peso L_c
WEIGHT_POST_DISTANCE: float = get_env("ARBO_WEIGHT_POST_DISTANCE", 0.30, float)    # w2: Peso D_p
WEIGHT_POWERLINE_DIST: float = get_env("ARBO_WEIGHT_POWERLINE_DIST", 0.30, float)   # w3: Peso D_re

# ------------------------------------------------------------------------------
# 10. LIMIARES REGULAMENTARES EM METROS (NORMALIZAÇÃO 0 A 1)
# ------------------------------------------------------------------------------
LIMIAR_MIN_CALCADA: float = get_env("ARBO_LIMIAR_MIN_CALCADA", MIN_SIDEWALK_WIDTH, float)
LIMIAR_IDEAL_CALCADA: float = get_env("ARBO_LIMIAR_IDEAL_CALCADA", IDEAL_SIDEWALK_WIDTH, float)

LIMIAR_MIN_POSTE: float = get_env("ARBO_LIMIAR_MIN_POSTE", 1.5, float)
LIMIAR_IDEAL_POSTE: float = get_env("ARBO_LIMIAR_IDEAL_POSTE", 5.0, float)

LIMIAR_MIN_FIACAO: float = get_env("ARBO_LIMIAR_MIN_FIACAO", 1.5, float)
LIMIAR_IDEAL_FIACAO: float = get_env("ARBO_LIMIAR_IDEAL_FIACAO", 3.0, float)

# ------------------------------------------------------------------------------
# 11. RAIOS DOS BUFFERS DE EXCLUSÃO RÍGIDA EM METROS (C_i = 0)
# ------------------------------------------------------------------------------
BUFFER_POSTE_M: float = get_env("ARBO_BUFFER_POSTE", 1.5, float)
BUFFER_FIACAO_M: float = get_env("ARBO_BUFFER_FIACAO", 1.5, float)
BUFFER_TUBULACAO_M: float = get_env("ARBO_BUFFER_TUBULACAO", 1.0, float)
BUFFER_GAS_M: float = get_env("ARBO_BUFFER_GAS", 3.0, float)
BUFFER_BUEIRO_M: float = get_env("ARBO_BUFFER_BUEIRO", 5.0, float)

# ------------------------------------------------------------------------------
# 12. AGRUPAMENTO ESPACIAL POR DENSIDADE (DBSCAN)
# ------------------------------------------------------------------------------
DBSCAN_RADIUS_M: float = get_env("ARBO_DBSCAN_RADIUS", 20.0, float)

# ------------------------------------------------------------------------------
# 13. JANELA FOCAL PARA MAPA DE PRIORIDADE ARBÓREA (priority_heatmap)
# ------------------------------------------------------------------------------
FOCAL_WINDOW_SIZE: int = get_env("ARBO_FOCAL_WINDOW_SIZE", 15, int)

# ------------------------------------------------------------------------------
# 14. PARÂMETROS BOTÂNICOS E REGRAS DA MATRIZ DE DECISÃO
# ------------------------------------------------------------------------------
RAIO_PRESENCA_FIACAO_M: float = get_env("ARBO_RAIO_PRESENCA_FIACAO_M", 3.0, float)  # Raio (m) para presença de fiação e restrição de porte H_max
MAX_TREE_HEIGHT_UNDER_WIRING: float = get_env("ARBO_MAX_TREE_HEIGHT_UNDER_WIRING", 5.0, float)
VALID_ROOT_TYPES: List[str] = _parse_list(get_env("ARBO_VALID_ROOT_TYPES", "Pivotante,Profunda", str))
EXCLUDED_TOXICITY: str = get_env("ARBO_EXCLUDED_TOXICITY", "Alta", str)
EXCLUDED_FOLIAGE_NEAR_DRAIN: str = get_env("ARBO_EXCLUDED_FOLIAGE_NEAR_DRAIN", "Caducifolia", str)
SCORE_BONUS_FAUNA: int = get_env("ARBO_SCORE_BONUS_FAUNA", 2, int)
SCORE_BONUS_GROWTH: int = get_env("ARBO_SCORE_BONUS_GROWTH", 1, int)

# ------------------------------------------------------------------------------
# 15. CONTROLE DE EXPORTAÇÃO AUTOMÁTICA DE MAPAS PNG
# ------------------------------------------------------------------------------
EXPORT_MAP_IMAGES: bool = get_env("ARBO_EXPORT_MAP_IMAGES", True, bool)

# ------------------------------------------------------------------------------
# 16. PARÂMETROS ESPACIAIS, SENTINELAS E REPRODUTIBILIDADE
# ------------------------------------------------------------------------------
MAX_SEARCH_DISTANCE_M: float = get_env("ARBO_MAX_SEARCH_DISTANCE_M", 5.0, float)  # Raio máximo (m) de busca por vizinho mais próximo para associar largura L_c aos centroides
NDVI_DENSE_CANOPY_THRESHOLD: float = get_env("ARBO_NDVI_DENSE_CANOPY_THRESHOLD", 0.50, float)  # Limiar de vegetação para dossel arbóreo denso consolidado
DIST_MIN_TUBULACAO_RAIZ_M: float = get_env("ARBO_DIST_MIN_TUBULACAO_RAIZ_M", 2.0, float)  # Distância mínima regulamentar (m) de tubulações subterrâneas para seleção de raiz
MIN_POLYGON_AREA_M2: float = get_env("ARBO_MIN_POLYGON_AREA_M2", 0.1, float)  # Área mínima (m²) para conservação de polígonos de calçada após limpeza
MIN_HOLE_AREA_M2: float = get_env("ARBO_MIN_HOLE_AREA_M2", 0.5, float)  # Área mínima (m²) para retenção de furos/ilhas internas de calçada
SENTINEL_NO_LAYER_DISTANCE: float = get_env("ARBO_SENTINEL_NO_LAYER_DISTANCE", 9999.0, float)  # Distância sentinela (m) quando camada de infraestrutura não está presente
SENTINEL_BOTANICAL_DISTANCE: float = get_env("ARBO_SENTINEL_BOTANICAL_DISTANCE", 99.0, float)  # Distância sentinela (m) sem restrição no motor botânico
PERCENTILE_MIN_NORMALIZATION: float = get_env("ARBO_PERCENTILE_MIN_NORMALIZATION", 1.0, float)  # Percentil inferior para normalização empírica de índices
PERCENTILE_MAX_NORMALIZATION: float = get_env("ARBO_PERCENTILE_MAX_NORMALIZATION", 99.0, float)  # Percentil superior para normalização empírica de índices
RANDOM_SEED: int = get_env("ARBO_RANDOM_SEED", 42, int)  # Semente fixa para reprodutibilidade estrita

# ------------------------------------------------------------------------------
# 17. CONFIGURAÇÃO DE LOGGING
# ------------------------------------------------------------------------------
ARBO_LOG_LEVEL: str = get_env("ARBO_LOG_LEVEL", "INFO", str).strip().upper()
ARBO_LOG_FILE: Path = Path(get_env("ARBO_LOG_FILE", "src/logs/info.log", str))


_CURRENT_RUN_OUTPUT_DIR: Optional[Path] = None


def set_run_output_context(run_output_dir: Optional[Path]) -> None:
    """Define ou reseta o diretório de saída para a execução atual (datetime + local)."""
    global _CURRENT_RUN_OUTPUT_DIR
    _CURRENT_RUN_OUTPUT_DIR = Path(run_output_dir) if run_output_dir else None


def get_current_run_output_dir() -> Optional[Path]:
    """
    Retorna o diretório de execução atual ativo, se configurado.

    DEPRECIADO: sem uso no pipeline principal (apenas testes). Será removido em versão futura.
    """
    warnings.warn(
        "get_current_run_output_dir está DEPRECIADO e será removido em versão futura.",
        DeprecationWarning,
        stacklevel=2,
    )
    return _CURRENT_RUN_OUTPUT_DIR


def get_output_dir(subfolder: Optional[str] = None) -> Path:
    """
    Retorna o caminho absoluto do diretório de artefatos de saída.
    Se um contexto de execução estiver ativo (ex: datetime_local), grava dentro dele.
    Caso contrário, grava na raiz base de OUTPUT_DIR (mantido para comparativos).
    """
    base = _CURRENT_RUN_OUTPUT_DIR if _CURRENT_RUN_OUTPUT_DIR is not None else OUTPUT_DIR
    target = base / subfolder if subfolder else base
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

