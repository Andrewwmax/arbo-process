"""
Módulo utils.py: Parâmetros configuráveis globais do módulo width_analysis.
"""

SAMPLE_DISTANCE: float = 1.0          # Passo de amostragem ao longo do eixo em metros
CROSS_SECTION_LENGTH: float = 100.0   # Comprimento total da linha perpendicular em metros
SIMPLIFY_TOLERANCE: float = 0.05      # Tolerância para simplificação de geometrias
TANGENT_WINDOW: float = 0.25          # Janela móvel de cálculo de tangente em metros
MINIMUM_BRANCH_LENGTH: float = 3.0    # Comprimento mínimo para descarte de ramificações
