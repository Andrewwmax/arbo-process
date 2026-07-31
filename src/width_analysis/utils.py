from src.config import (
    EXTRA_SAMPLE_DISTANCE,
    EXTRA_CROSS_SECTION_LENGTH,
    EXTRA_SIMPLIFY_TOLERANCE,
    EXTRA_TANGENT_WINDOW,
    EXTRA_MINIMUM_BRANCH_LENGTH,
)

# Parâmetros configuráveis lidos via variáveis de ambiente com prefixo ARBO_EXTRA_ANALISES_*
SAMPLE_DISTANCE: float = EXTRA_SAMPLE_DISTANCE          # Passo de amostragem ao longo do eixo em metros (ARBO_EXTRA_ANALISES_SAMPLE_DISTANCE)
CROSS_SECTION_LENGTH: float = EXTRA_CROSS_SECTION_LENGTH   # Comprimento total da linha perpendicular em metros (ARBO_EXTRA_ANALISES_CROSS_SECTION_LENGTH)
SIMPLIFY_TOLERANCE: float = EXTRA_SIMPLIFY_TOLERANCE      # Tolerância para simplificação de geometrias (ARBO_EXTRA_ANALISES_SIMPLIFY_TOLERANCE)
TANGENT_WINDOW: float = EXTRA_TANGENT_WINDOW          # Janela móvel de cálculo de tangente em metros (ARBO_EXTRA_ANALISES_TANGENT_WINDOW)
MINIMUM_BRANCH_LENGTH: float = EXTRA_MINIMUM_BRANCH_LENGTH    # Comprimento mínimo para descarte de ramificações (ARBO_EXTRA_ANALISES_MINIMUM_BRANCH_LENGTH)
