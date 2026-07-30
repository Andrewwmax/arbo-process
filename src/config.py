"""
Módulo de Configuração Global do Modelo de Arborização Urbana (arbo-process).

Contém os pesos globais da Métrica Espacial (ME_p), limiares regulamentares,
raios dos buffers de exclusão rígida e referencial cartográfico padrão.
"""
import os

from pathlib import Path

# Sistema de Referência de Coordenadas Padrão (SIRGAS 2000 / UTM zone 24S)
DEFAULT_CRS: str = "EPSG:31984"

# Pesos Globais da Métrica Espacial (ME_p) - A soma deve obrigatoriamente ser 1.0
WEIGHT_SIDEWALK_WIDTH: float = 0.40  # w1: Peso da largura da calçada (L_c)
WEIGHT_POST_DISTANCE: float = 0.30   # w2: Peso da distância ao poste (D_p)
WEIGHT_POWERLINE_DIST: float = 0.30  # w3: Peso da distância à fiação (D_re)

# Limiares Regulamentares em Metros (Normalização 0 a 1)
LIMIAR_MIN_CALCADA: float = 1.5      # Norm(L_c) = 0 se L_c < 1.5m
LIMIAR_IDEAL_CALCADA: float = 2.5    # Norm(L_c) = 1 se L_c >= 2.5m

LIMIAR_MIN_POSTE: float = 1.5        # Norm(D_p) = 0 se D_p < 1.5m
LIMIAR_IDEAL_POSTE: float = 5.0      # Norm(D_p) = 1 se D_p >= 5.0m

LIMIAR_MIN_FIACAO: float = 1.5       # Norm(D_re) = 0 se D_re < 1.5m
LIMIAR_IDEAL_FIACAO: float = 3.0     # Norm(D_re) = 1 se D_re >= 3.0m

# Raios dos Buffers de Exclusão Rígida em Metros (C_i = 0)
BUFFER_POSTE_M: float = 1.5          # Raio de exclusão ao redor de postes
BUFFER_FIACAO_M: float = 1.5         # Faixa de exclusão sob linhas elétricas
BUFFER_TUBULACAO_M: float = 1.0      # Faixa de exclusão sobre redes de água/esgoto
BUFFER_BUEIRO_M: float = 5.0         # Raio de exclusão para espécies caducifólias próximo a bueiros

# Parâmetros de Agrupamento Espacial por Densidade (DBSCAN)
DBSCAN_RADIUS_M: float = 20.0        # Raio espacial em metros para agrupamento e consolidação de 1 cova por cluster

# Tamanho da Janela Focal para Mapa de Prioridade Arbórea (priority_heatmap)
# Pode ser configurado via variável de ambiente (ex: export FOCAL_WINDOW_SIZE=15)
FOCAL_WINDOW_SIZE: int = int(os.getenv("FOCAL_WINDOW_SIZE", "15"))


def get_output_dir(subfolder: str) -> Path:
    """Retorna o caminho absoluto do diretório de artefatos de saída em 04_Codigo_e_Processamento/02_Outputs_Produtos/."""
    base_output = Path(__file__).resolve().parent.parent.parent.parent / "02_Outputs_Produtos"
    target = base_output / subfolder
    target.mkdir(parents=True, exist_ok=True)
    return target


def validate_weights() -> bool:
    """Valida se a soma dos pesos globais da Métrica Espacial é estritamente 1.0."""
    total = WEIGHT_SIDEWALK_WIDTH + WEIGHT_POST_DISTANCE + WEIGHT_POWERLINE_DIST
    if round(total, 6) != 1.0:
        raise ValueError(
            f"Erro de configuração: A soma dos pesos deve ser 1.0. Soma atual: {total}"
        )
    return True
